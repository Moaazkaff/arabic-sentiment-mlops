pipeline {
    agent any

    environment {
        DOCKERHUB_CREDENTIALS = credentials('dockerhub')
    }

    triggers {
        pollSCM('H/5 * * * *')
    }

    stages {
        stage('Dockerhub login') {
            steps {
                sh 'echo $DOCKERHUB_CREDENTIALS_PSW | docker login -u $DOCKERHUB_CREDENTIALS_USR --password-stdin'
            }
        }

        stage('Deploy with Ansible') {
            steps {
                sh 'ansible-playbook playbook.yml'
            }
        }
    }

    post {
        always {
            sh 'docker logout'
        }
    }
}